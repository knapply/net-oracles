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
        forms = [x for d in declare for x in d["forms"].values()]
        self.assertEqual({x["known"] for x in forms}, {True, False}, lines)
        self.assertRegex(lines[0], r"\d of them equal bct too, a reading the manifest knows for this measure \(\w")    # with its reason
        spec = refs.load_manifest(REFS, {"betweenness"})[0][2]
        for x in forms:
            self.assertEqual(x["known"], all(verify.listed_reading(f, spec) for f in x["reading"]))
            self.assertEqual(x["known"], x["reading"] == [{"same_as": "bct"}])
        self.assertIn("All equal 2 times the reference", lines[0])        # no arbitrary tool's name where they agree
        self.assertIn("no source of the measure documents that, so no run with it declared passes; the short way is to convert it in the "
                      "adapter: multiply your value by 1/2", lines[0])
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, "readings.toml")
            readings.write_declarations(path, declare)
            with open(path) as f:
                text = f.read()
        self.assertEqual(text.count("the manifest does not know it"), 1)
        got = tomllib.loads(text)["documented"]
        self.assertEqual(got, [{"measure": "betweenness", "reason": "", "reading": [{"same_as": "bct"}, {"scale": 2.0}]}])

    def test_a_pagerank_that_sums_to_n(self):
        lines, declare, items = self.one("pagerank", lambda n, v: [n * x for x in v["definition"]], graphs=SIMPLE)
        # sknetwork among them: it departs from the established value, and n times that is what the answer is
        self.assertIn("All equal n times the reference; no source of the measure documents that", lines[0])
        self.assertEqual([(d["failing"], [x["rows"] for x in d["forms"].values()]) for d in declare],
                         [(len(items), [len(items)])])
        self.assertIn("pagerank/sknetwork", " ".join(items))

    def test_a_count_of_the_network_is_named_as_such(self):
        for word, k in (("m", lambda g: g["m"]), ("1/(n(n - 1))", lambda g: 1 / (g["n"] * (g["n"] - 1))), ("(n - 1)(n - 2)/2", lambda g: (g["n"] - 1) * (g["n"] - 2) / 2)):
            sizes = {g["n"]: k(g) for x, g in verify.corpus(REFS).items() if x in SIMPLE}
            lines, declare, _i = self.one("betweenness", lambda n, v, sizes=sizes: [sizes[n] * x for x in v["definition"]], graphs=SIMPLE)
            self.assertIn(f"All equal {word} times the reference", lines[0])
            self.assertEqual([x["reading"] for d in declare for x in d["forms"].values()], [[{"scale": word}]])

    def test_ordered_pairs_over_a_collapsed_multigraph_is_named_with_its_source(self):
        """Twice NetworkX's value: ordered pairs, and parallel edges as one. On the multigraph no factor of
        the established value gives it, only another tool's output does."""
        lines, declare, items = self.one("betweenness", lambda n, v: [2 * x for x in v["networkx"]])
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], "All equal (bct|2 times the reference)|equal 2 times the reference.*equal bct")
        self.assertTrue(declare)

    def test_a_reading_offered_is_one_the_runner_holds(self):
        """What is offered is well formed, holds at the row's tolerance, and stops holding when one number
        of the value moves."""
        _l, declare, items = self.one("betweenness", lambda n, v: [2 * x for x in v["networkx"]])
        spec = refs.load_manifest(REFS, {"betweenness"})[0][2]
        tol = {"rel": float(spec["tolerance"]["rel"]), "abs": float(spec["tolerance"]["abs"])}
        forms = [x["reading"] for d in declare for x in d["forms"].values()]
        for reading in forms:
            self.assertEqual(declmod.problems(reading, tuple(spec["oracles"])), [])
        for it in (it for it in items.values() if it["klass"] == "FAIL"):
            named = {x: readings.output(REFS, x, "betweenness", it["fixture"], {"betweenness": spec}, {})
                     for reading in forms for x in declmod.same_as(reading)}
            ours = list(it["ours_full"])
            self.assertTrue([f for f in forms if declmod.holds_for_row(f, ours, it["ref_full"], tol, named)[0]], it["id"])
            ours[ours.index(max(ours))] *= 1.01
            self.assertFalse([f for f in forms if declmod.holds_for_row(f, ours, it["ref_full"], tol, named)[0]], it["id"])

    def test_the_same_function_under_another_option(self):
        """Closeness divided by (n - 1), as the entry `closeness_normalized` has it, answered for `closeness`."""
        specs = {k: s for _a, k, s in refs.load_manifest(REFS)}
        self.assertIn("definition/closeness_normalized",
                      readings.names_for("closeness", specs, {"closeness": [k for k, s in specs.items() if (
                          s.get("params") or {}).get("fn") == "closeness"]}))

    def test_a_reading_names_only_the_options_that_the_answers_show(self):
        """Closeness with the direction ignored equals `closeness_all` (mode all, normalized) where one node is reached and normalizing
        changes nothing: the answers show the direction and not the normalization, so the second is not named and nothing is offered."""
        specs = {k: s for _a, k, s in refs.load_manifest(REFS)}
        graphs = [g for g, x in verify.corpus(REFS).items() if x["directed"]]
        both = {g: [readings.output(REFS, "definition/" + e, e, g, specs, {}) for e in ("closeness_all", "closeness")] for g in graphs}
        by_fn = {"closeness": [k for k, s in specs.items() if (s.get("params") or {}).get("fn") == "closeness"]}

        def get(name, fx):
            return readings.output(REFS, name, name.split("/")[1], fx, specs, {})
        shown, idle = readings.options("closeness", "definition/closeness_all", specs, by_fn, get, ["repeated_arc_dir"])
        self.assertEqual(set(shown) | set(idle), {"mode", "normalized"})
        wide = [g for g in graphs if both[g][0] and both[g][1]]
        self.assertEqual(readings.options("closeness", "definition/closeness_all", specs, by_fn, get, wide),
                         ({"mode": ("all", "out"), "normalized": (True, False)}, {}))
        # a function of its own, where every entry is made up: an option that changes nothing is idle, the other is shown
        made = {k: {"params": dict(fn="f", **p)} for k, p in (("e", {"a": 1, "b": 1}), ("both", {"a": 2, "b": 2}), ("a", {"a": 2, "b": 1}))}
        out = {"e": [1.0, 2.0], "both": [3.0, 4.0], "a": [3.0, 4.0]}
        got = readings.options("e", "x/both", made, {"f": list(made)}, lambda name, fx: out[name.split("/")[1]], ["g"])
        self.assertEqual(got, ({"a": (2, 1)}, {"b": (2, 1)}))
        rows = [{"id": "g/e/x", "entry": "e", "fixture": "g"}]
        found = readings.shown_only({"g/e/x": [("x/both", [{"same_as": "x/both"}])]}, rows, made, {"f": list(made)},
                                    lambda name, fx: out[name.split("/")[1]])
        self.assertEqual(found, {"g/e/x": [("the measure with a 2, here 1", None)]})

    def test_the_kinds_of_input_that_the_failing_graphs_share(self):
        cat = {"a": {"directed": False, "tags": ["loops"]}, "b": {"directed": False, "tags": ["loops", "isolates"]},
               "c": {"directed": True, "tags": ["loops"]}, "d": {"directed": False, "tags": ["isolates"]}}
        self.assertEqual(readings.shared_kinds(["a", "b", "c"], ["d"], cat), [("loops",)])
        self.assertEqual(readings.shared_kinds(["a", "b"], ["c", "d"], cat), [("undirected", "loops")])
        self.assertEqual(readings.shared_kinds(["a", "d"], ["b"], cat), [])        # b has all that the two share, and agrees
        self.assertEqual(readings.shared_kinds(["a", "b"], [], cat), [])
        self.assertEqual({k for k in readings.KIND_WORDS}, set(readings.declinedmod.INPUTS))

    def test_a_partial_table_takes_part_in_the_convention(self):
        """Half the normalized betweenness: the published numbers of kite are half too, to their three digits."""
        items, b = world("betweenness_normalized", lambda n, v: [x / 2 for x in v["definition"]], graphs=("kite",))
        key, spec = "betweenness_normalized", b.manifest[0][2]
        table = refs.mode_values(refs.read_reference(refs.golden_path(REFS, "published", "kite", key), spec)[0], "values")
        half = readings.output(REFS, "definition", key, "kite", {key: spec}, {})
        it = dict(items[0], id=f"kite/{key}/published", oracle="published", special="partial", outcome="mismatch.value", klass="FAIL",
                  ours_full=[x / 2 for x in half], ref_full=table)
        tol = {"rel": 0.0, "abs": float(spec["oracles"]["published"]["tolerance"]["abs"])}
        b.spec["rows"].append({"id": it["id"], "tol": tol})
        self.assertEqual(readings.explain([it], b, REFS)[0][it["id"]], [("1/2 times the reference", [{"scale": 0.5}])])
        # declared, the row is held to the reading at the numbers the table holds, and a wrong one fails
        m = {"special": "partial", "own_reading": [{"scale": 0.5}], "own_listed": [{"scale": 0.5}], "mode": "values", "named": {}}
        gap = [*table[:1], float("nan"), *table[2:]]
        self.assertEqual(verify.own_fit(m, it["ours_full"], gap, tol)[::2], (True, verify.OWN_TESTED))
        self.assertIs(verify.own_fit(m, [*it["ours_full"][:-1], 0.5], gap, tol)[0], False)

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

    def test_a_fault_on_top_of_a_convention_is_written_with_what_stays_wrong(self):
        def mixed(n, v):
            x = [2 * y for y in v["definition"]]
            if n == 34:
                x[0] += 1
            return x
        lines, declare, _i = self.one("betweenness", mixed, graphs=("karate", "kite", "les_miserables"))
        self.assertIn("equal 2 times the reference", lines[0])
        self.assertIn("fit no reading tried, so no convention explains this measure", lines[0])
        (d,), path = declare, os.path.join(tempfile.mkdtemp(), "readings.toml")
        fit = sum(x["rows"] for x in d["forms"].values())
        self.assertTrue(0 < fit < d["failing"])
        readings.write_declarations(path, declare)
        with open(path) as f:
            self.assertIn(f"{d['failing'] - fit} of them fit none of this: they stay wrong", f.read())

    def test_a_tool_that_stops_early_is_named_with_its_rule(self):
        """The values of powerlaw and of sna as a candidate's: no agreement and no bare fault, but the tool's stopping rule."""
        for key, tool, rule in (("gt_plfit_alpha", "powerlaw", "Nelder-Mead"), ("lr_qap", "sna", "glm stops when"),
                                ("network_lag_model", "sna", "a step that raises the log-likelihood")):
            lines, declare, items = self.one(key, lambda n, v: v[tool], graphs=("florentine", "cut_node_multi", "davis_twomode"))
            self.assertRegex(lines[0], f"All equal {tool} \\(.*{rule}.*\\); declare it or change it", key)
            self.assertEqual([x["reading"] for d in declare for x in d["forms"].values()], [[{"same_as": tool}]])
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
        self.assertEqual(got, [{"measure": "pagerank", "reason": "", "reading": [{"scale": "n"}]}])


if __name__ == "__main__":
    unittest.main()
