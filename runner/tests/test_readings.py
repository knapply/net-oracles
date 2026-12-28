"""What a wrong value would be right as (runner/readings.py), on the reference outputs of the
repository: a convention nobody declared is named, a wrong value is not excused."""
import os
import tempfile
import tomllib
import types
import unittest

from runner import config, declared as declmod, judge as judgemod, readings, references as refs, verify

REFS = os.path.join(config.REPO, "harness")
SIMPLE = ("karate", "kite", "les_miserables")
GRAPHS = ("karate", "kite", "les_miserables", "gnp_und_sparse", "multi_loops_und")


_load = refs.load_manifest


def setUpModule():
    """The manifest is read once: every test asks for all of it."""
    every = _load(REFS)
    refs.load_manifest = lambda d, keys=None, overlay=None: [e for e in every if keys is None or e[1] in keys]


def tearDownModule():
    refs.load_manifest = _load


def world(key, answer, graphs=GRAPHS):
    """(items, b) of a run of one measure whose value on a graph is answer(n, {oracle: value})."""
    manifest = refs.load_manifest(REFS, {key})
    spec = manifest[0][2]
    catalog = verify.corpus(REFS)
    items, rows, meta = [], [], {}
    tags = {fx: set(catalog[fx]["tags"]) | {"directed" if catalog[fx]["directed"] else "undirected"} for fx in graphs}
    for fx in graphs:
        vals = {o: readings.output(REFS, o, key, fx, {key: spec}, {}) for o in spec["oracles"]}
        for o, block in spec["oracles"].items():
            own = dict(spec.get("tolerance", {}), **block.get("tolerance", {}))
            meta[f"{fx}/{key}/{o}"] = {
                "mode": spec.get("compare", "values"), "coarse": verify.coarse_side(None, own, spec.get("tolerance", {}), None, None),
                "decl": "undefined" if fx in block.get("undefined_on", ()) else "differs" if fx in block.get("differs_on", ())
                or declmod.difference_tags(block, fx) & tags[fx] else None}
            rows.append({"id": f"{fx}/{key}/{o}", "tol": {k: float(own.get(k, 0)) for k in ("rel", "abs")}})
        vals = {o: v for o, v in vals.items() if v is not None}
        ours = answer(catalog[fx]["n"], vals)
        for o, ref in vals.items():
            t = dict(spec.get("tolerance", {}), **spec["oracles"][o].get("tolerance", {}))
            tol = {"rel": float(t.get("rel", 0)), "abs": float(t.get("abs", 0))}
            out, detail = judgemod.compare(ours, ref, [], dict(judgemod.DEFAULT_TOL, **tol))
            rid = f"{fx}/{key}/{o}"
            it = {"id": rid, "fixture": fx, "entry": key, "oracle": o, "outcome": str(out), "detail": detail, "class": str(out),
                  "klass": "pass" if out == "match" else "FAIL", "canary": False, "special": None}
            if out != "match":
                it["ours_full"], it["ref_full"] = ours, ref
            items.append(it)
    return items, types.SimpleNamespace(catalog=catalog, manifest=manifest, meta=meta, spec={"rows": rows})


class Readings(unittest.TestCase):
    def one(self, key, answer, **kw):
        items, b = world(key, answer, **kw)
        lines, declare = readings.screen(items, b, REFS)
        return [x for x in lines if x.startswith("WRONG")], declare, {i["id"]: i for i in items}

    def test_a_reading_the_manifest_knows_is_offered_first(self):
        """Twice the value: `bct` documents it where it answers, and on the other rows the fit that no source documents says so."""
        lines, declare, _its = self.one("betweenness", lambda n, v: [2 * x for x in v["definition"]])
        by = {d["known"] for d in declare}
        self.assertEqual(by, {True, False}, lines)
        self.assertRegex(lines[0], r"\d of them equal bct too, a reading the manifest knows for this measure \(\w")    # with its reason
        spec = refs.load_manifest(REFS, {"betweenness"})[0][2]
        for d in declare:
            self.assertEqual(d["known"], all(verify.listed_reading(f, spec) for f in d["reading"]))
            self.assertEqual(d["known"], d["reading"] == [{"same_as": "bct"}])
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, "readings.toml")
            readings.write_declarations(path, declare)
            with open(path) as f:
                text = f.read()
        self.assertEqual(text.count("the manifest does not know it"), sum(not d["known"] for d in declare))
        self.assertEqual(len(tomllib.loads(text)["documented"]), len(declare))

    def test_a_pagerank_that_sums_to_n(self):
        lines, declare, items = self.one("pagerank", lambda n, v: [n * x for x in v["definition"]], graphs=SIMPLE)
        self.assertIn("All equal n times the reference; declare it or change it", lines[0])
        self.assertEqual(len(declare), sum(i["klass"] == "FAIL" for i in items.values()))

    def test_ordered_pairs_over_a_collapsed_multigraph_is_named_with_its_source(self):
        """Twice NetworkX's value: ordered pairs, and parallel edges as one. On the multigraph no factor of
        the established value gives it, only another tool's output does."""
        lines, declare, items = self.one("betweenness", lambda n, v: [2 * x for x in v["networkx"]])
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], "All equal (bct|2 times networkx)")
        self.assertTrue(declare)

    def test_a_reading_offered_is_one_the_runner_holds(self):
        """What is offered is well formed, holds at the row's tolerance, and stops holding when one number
        of the value moves."""
        _l, declare, items = self.one("betweenness", lambda n, v: [2 * x for x in v["networkx"]])
        spec = refs.load_manifest(REFS, {"betweenness"})[0][2]
        tol = {"rel": float(spec["tolerance"]["rel"]), "abs": float(spec["tolerance"]["abs"])}
        for d in declare:
            it = items[f"{d['fixture']}/{d['measure']}/{d['oracle']}"]
            self.assertEqual(declmod.problems(d["reading"], tuple(spec["oracles"])), [])
            named = {x: readings.output(REFS, x, "betweenness", d["fixture"], {"betweenness": spec}, {})
                     for x in declmod.same_as(d["reading"])}
            ours = list(it["ours_full"])
            self.assertTrue(declmod.holds_for_row(d["reading"], ours, it["ref_full"], tol, named)[0])
            ours[ours.index(max(ours))] *= 1.01
            self.assertFalse(declmod.holds_for_row(d["reading"], ours, it["ref_full"], tol, named)[0])

    def test_the_same_function_under_another_option(self):
        """Closeness divided by (n - 1), as the entry `closeness_normalized` has it, answered for `closeness`."""
        specs = {k: s for _a, k, s in refs.load_manifest(REFS)}
        self.assertIn("definition/closeness_normalized",
                      readings.names_for("closeness", specs, {"closeness": [k for k, s in specs.items() if (
                          s.get("params") or {}).get("fn") == "closeness"]}))

    def test_a_wrong_value_is_excused_by_nothing(self):
        def wrong(n, v):
            x = list(v["definition"])
            i = max(range(len(x)), key=lambda j: x[j])
            x[i] *= 1.1
            return x
        lines, declare, _i = self.one("betweenness", wrong)
        self.assertIn("No reading tried fits; the smallest is kite against", lines[0])
        self.assertEqual(declare, [])

    def test_the_example_shows_two_numbers_where_a_row_has_them(self):
        catalog = {"small": {"n": 3, "m": 2}, "large": {"n": 30, "m": 60}}
        words = {"fixture": "small", "oracle": "bct", "detail": "fits neither the reference nor its declared difference (x): index 0"}
        plain = {"fixture": "large", "oracle": "igraph", "detail": "index 3: 1.5 against 2.0"}
        self.assertIs(readings._example([words, plain], catalog), plain)
        self.assertIs(readings._example([words], catalog), words)
        self.assertEqual(readings._example([plain, dict(plain, fixture="small")], catalog)["fixture"], "small")

    def test_a_fault_on_top_of_a_convention_offers_nothing_to_declare(self):
        def mixed(n, v):
            x = [2 * y for y in v["definition"]]
            if n == 34:
                x[0] += 1
            return x
        lines, declare, _i = self.one("betweenness", mixed, graphs=("karate", "kite", "les_miserables"))
        self.assertIn("equal 2 times the reference", lines[0])
        self.assertIn("fit no reading tried, so no convention explains this measure", lines[0])
        self.assertNotIn("declare it", lines[0])
        self.assertEqual(declare, [])

    def test_a_tool_that_stops_early_is_named_with_its_rule(self):
        """The values of powerlaw and of sna as a candidate's: no agreement and no bare fault, but the tool's stopping rule."""
        for key, tool, rule in (("gt_plfit_alpha", "powerlaw", "Nelder-Mead"), ("lr_qap", "sna", "glm stops when"),
                                ("network_lag_model", "sna", "a step that raises the log-likelihood")):
            lines, declare, items = self.one(key, lambda n, v: v[tool], graphs=("florentine", "cut_node_multi", "davis_twomode"))
            self.assertRegex(lines[0], f"All equal {tool} \\(.*{rule}.*\\); declare it or change it", key)
            self.assertEqual({d["reading"][0]["same_as"] for d in declare}, {tool})
            self.assertEqual({i["oracle"] for i in items.values() if i["klass"] == "FAIL"}, {"definition"})

    def test_a_reason_is_given_on_its_own_networks_alone(self):
        """sna's lag model passes the end of the parameter space on one network, and stops early on the others."""
        lines, _d, _i = self.one("network_lag_model", lambda n, v: v["sna"], graphs=("florentine", "davis_twomode", "gnp_dir_dense"))
        self.assertRegex(lines[0], r"2: lnam looks for rho .*; 1: The likelihood still rises at rho = -1|1: The likelihood still rises "
                                   r"at rho = -1.*; 2: lnam looks for rho")

    def test_an_answer_stopped_early_by_itself_is_named_and_not_offered(self):
        lines, declare, _i = self.one("gt_plfit_alpha", lambda n, v: [v["definition"][0] + 7e-5], graphs=("florentine", "davis_twomode"))
        self.assertRegex(lines[0], "All within the tolerance that powerlaw is given and not the measure's: stopped early .*Nelder-Mead")
        self.assertEqual(declare, [])
        lines, declare, _i = self.one("gt_plfit_alpha", lambda n, v: [v["definition"][0] + 3e-3], graphs=("florentine", "davis_twomode"))
        self.assertIn("No reading tried fits", lines[0])

    def test_no_value_where_a_tool_has_none_is_named_with_the_reason(self):
        lines, declare, _i = self.one("gt_plfit_distance", lambda n, v: [float("nan")], graphs=("star8",))
        self.assertIn("All give no value where there is one, as pyigraph does (igraph refuses star8", lines[0])
        self.assertEqual(declare, [])
        lines, _d, _i = self.one("gt_plfit_distance", lambda n, v: [float("nan")], graphs=("florentine",))
        self.assertIn("No reading tried fits", lines[0])

    def test_a_declared_row_says_what_the_manifest_says_of_the_tool(self):
        _items, b = world("gt_plfit_alpha", lambda n, v: v["powerlaw"], graphs=("florentine",))
        m = {"fixture": "florentine", "entry": "gt_plfit_alpha", "own_reading": [{"same_as": "powerlaw"}]}
        self.assertIn("the manifest of powerlaw: powerlaw 2.0.0 looks for the exponent", verify.own_note(b, m))
        self.assertEqual(verify.own_note(b, dict(m, own_reading=[{"scale": 2}])), "")

    def test_a_swap_is_not_a_convention(self):
        lines, declare, _i = self.one("betweenness", lambda n, v: v["definition"][::-1], graphs=("karate", "kite"))
        self.assertIn("in another order: a numbering or a swap", lines[0])
        self.assertEqual(declare, [])

    def test_a_ratio_of_two_single_numbers_is_no_reading(self):
        lines, declare, _i = self.one("diameter", lambda n, v: [2 * v["definition"][0]], graphs=("karate", "kite"))
        self.assertNotIn("times", lines[0])
        self.assertEqual(declare, [])

    def test_a_fault_that_stops_every_row_is_one_line(self):
        items, b = world("betweenness", lambda n, v: v["definition"])
        for it in items:
            it.update(outcome="blocked:wrong_input", klass="INFRA", detail="degree digest differs")
        lines, _d = readings.screen(items, b, REFS)
        self.assertEqual(lines[1:], [f"NO ANSWER blocked:wrong_input: {len(items)} rows of betweenness: degree digest "
                                     "differs"])

    def test_the_file_written_is_toml_with_the_reason_left_to_the_author(self):
        _l, declare, _i = self.one("pagerank", lambda n, v: [n * x for x in v["definition"]], graphs=SIMPLE)
        p = os.path.join(tempfile.mkdtemp(), "readings.toml")
        readings.write_declarations(p, declare)
        with open(p, "rb") as f:
            got = tomllib.load(f)["documented"]
        self.assertEqual([d["reading"] for d in got], [d["reading"] for d in declare])
        self.assertEqual({d["reason"] for d in got}, {""})


if __name__ == "__main__":
    unittest.main()
