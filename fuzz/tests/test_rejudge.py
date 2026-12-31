"""The values of one run judged by the rules of another commit (fuzz/rejudge.py): what changed between the two is
refused and not judged, and the result says which tree made the values and which judged them.

    python3 -m unittest discover -s fuzz/tests -v
"""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "scripts"), str(ROOT / "harness")]
import rejudge  # noqa: E402

DEF, NX, R = "descriptive_definition_oracle.py", "descriptive_networkx_oracle.py", "r_core.R"
ENTRY = "diameter"


def head() -> str:
    return rejudge.git("rev-parse", "HEAD").decode().strip()


class Trees(unittest.TestCase):
    """What a script reads, in two exported trees of which one is changed."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.tree = rejudge.export(head(), Path(cls.tmp.name).resolve())
        cls.before = rejudge.reads(cls.tree, [DEF, NX, R])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def after(self, path: str, change, same=frozenset()) -> dict:
        p = self.tree / path
        was = p.read_text()
        try:
            p.write_text(change(was))
            return rejudge.changed(self.before, rejudge.reads(self.tree, [DEF, NX, R]), same)
        finally:
            p.write_text(was)

    def test_the_same_tree_changes_nothing(self):
        self.assertEqual(sorted(self.before), sorted([DEF, NX, R]))
        self.assertEqual(self.after("harness/common.py", lambda s: s), {})

    def test_a_tree_from_before_a_file_of_the_rule(self):
        """The plant: a commit whose harness has no manifest_reads.py, which this tree's run_oracles.py imports."""
        ls = rejudge.git
        lacks = lambda *a: b"\n".join(x for x in ls(*a).splitlines() if not x.endswith(b"manifest_reads.py"))  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
                rejudge, "git", lambda *a: lacks(*a) if a[0] == "ls-tree" else ls(*a)):
            tree = rejudge.export(head(), Path(tmp).resolve())
            for f in rejudge.RULE:
                self.assertEqual((tree / f).read_bytes(), (ROOT / f).read_bytes(), f)
            self.assertEqual(sorted(rejudge.reads(tree, [DEF, R])), sorted([DEF, R]))

    def test_a_script_a_helper_a_lock_and_a_setting_are_seen(self):
        code = lambda s: s + "\nPLANTED = 1\n"      # noqa: E731
        line = lambda s: s + "\n# planted\n"        # noqa: E731
        self.assertEqual(self.after(f"harness/oracles/{DEF}", code), {DEF: [f"harness/oracles/{DEF}"]})
        self.assertEqual(sorted(self.after("harness/common.py", code)), [DEF, NX])
        self.assertEqual(sorted(self.after("harness/tools/locks/main.txt", line)), [DEF, NX])
        self.assertEqual(sorted(self.after("harness/tools/locks/r.txt", line)), [R])
        self.assertEqual(sorted(self.after("harness/unit.R", line)), [R])
        self.assertEqual(sorted(self.after("kernel.txt", lambda s: "{'X': '1'}")), sorted([DEF, NX, R]))

    def test_a_comment_or_a_docstring_reaches_no_value(self):
        self.assertEqual(self.after("harness/common.py", lambda s: "# planted\n" + s), {})
        self.assertEqual(self.after(f"harness/oracles/{NX}", lambda s: s.replace('"""', '"""Planted. ', 1)), {})

    def test_a_listed_pair_of_versions_is_taken_as_the_same_and_no_other_is(self):
        p = "harness/common.py"
        was = (self.tree / p).read_bytes()
        now = was + b"\nPLANTED = 1\n"
        same = {(p, rejudge.blob(was), rejudge.blob(now))}
        self.assertEqual(self.after(p, lambda s: s + "\nPLANTED = 1\n", same), {})
        self.assertEqual(sorted(self.after(p, lambda s: s + "\nPLANTED = 2\n", same)), [DEF, NX])

    def test_a_script_of_one_tree_only(self):
        gone = {k: v for k, v in self.before.items() if k != NX}
        self.assertIn("tree of the values", rejudge.changed(gone, self.before, set())[NX][0])
        self.assertIn("this tree", rejudge.changed(self.before, gone, set())[NX][0])

    def test_the_blob_is_the_name_git_gives(self):
        p = "harness/unit.py"
        want = subprocess.run(["git", "-C", str(ROOT), "rev-parse", f"HEAD:{p}"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(self.before[DEF][p][0], want)

    def test_the_list_of_equal_versions_reads(self):
        for path, before, after in rejudge.same_values():
            self.assertNotEqual(before, after, path)
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "x.tsv"
            f.write_text("path\tbefore\tafter\treason\na\tb\tc\t\n")
            with self.assertRaises(SystemExit):
                rejudge.same_values(f)


class Entries(unittest.TestCase):
    OLD = {"x": {"params": {"fn": "x"}, "applies_to": "any", "oracles": {"networkx": {"call": "a"}, "definition": {}}},
           "y": {"params": {"fn": "y"}, "applies_to": "any", "oracles": {"networkx": {}, "sna": {}}}}

    def refused(self, change=None, moved=None):
        new = json.loads(json.dumps(self.OLD))
        if change:
            change(new)
        wrote = [("a_networkx_oracle.py", {"networkx"}, "a", None), ("tool_oracle.py", {"definition"}, None, None),
                 ("r_b.R", None, "b", None), ("c_sna_oracle.py", {"sna"}, "c", {"y", "z"})]
        return rejudge.refusals(self.OLD, new, {"x": "a", "y": "b"}, wrote, {s: ["f"] for s in moved or ()})

    def test_only_the_entries_a_changed_script_writes(self):
        self.assertEqual(self.refused(), {})
        self.assertEqual(self.refused(moved=["a_networkx_oracle.py"]), {"x": "networkx: a_networkx_oracle.py changed (f)"})
        self.assertEqual(list(self.refused(moved=["tool_oracle.py"])), ["x"])
        self.assertEqual(list(self.refused(moved=["r_b.R"])), ["y"])
        self.assertEqual(list(self.refused(moved=["c_sna_oracle.py"])), ["y"])      # of another area, by its fn

    def test_the_call_and_the_declarations_that_keep_a_tool_from_being_asked(self):
        self.assertEqual(self.refused(lambda m: m["x"]["params"].update(k=1)), {"x": "its params changed"})
        self.assertIn("undefined_when", self.refused(lambda m: m["x"]["oracles"]["networkx"].update(undefined_when=["loops"]))["x"])
        self.assertIn("not asked", self.refused(lambda m: m["x"]["oracles"].update(igraph={}))["x"])
        self.assertIn("not in the manifest", self.refused(lambda m: m.update(z=m["x"]))["z"])

    def test_an_entry_judged_by_means_of_a_refused_one_is_refused(self):
        m = {"a": {"oracles": {"t": {"expect": [{"same_as": "definition/b"}]}}}, "b": {"oracles": {}},
             "c": {"oracles": {"t": {}}}, "d": {"oracles": {"t": {}}}}
        known = {("c", "t"): [{"entry": "c", "same_as": "definition/a"}], ("d", "t"): [{"entry": "d"}]}
        self.assertEqual(sorted(rejudge.with_dependents({"b": "x"}, m, known)), ["a", "b", "c"])
        self.assertEqual(rejudge.with_dependents({}, m, known), {})

    def test_words_and_tolerances_are_this_tree_s_to_say(self):
        def change(m):
            m["x"]["tolerance"] = {"rel": 1e-9}
            m["x"]["oracles"]["networkx"].update(call="b", reason="c", differs_when=["loops"])
        self.assertEqual(self.refused(change), {})


class Writers(unittest.TestCase):
    def test_what_the_scripts_of_every_area_write_is_foreseen(self):
        """Run on a small graph, a script with AREA = None writes no entry that `writes` does not give it."""
        import os
        try:
            import networkx  # noqa: F401
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("networkx, scipy")
        import triage
        from run_oracles import declared_oracles
        mdir = ROOT / "harness" / "manifest"
        manifest, areas = triage.load_manifest(mdir), triage.areas_of(mdir)
        names = [p.name for p in (ROOT / "harness" / "oracles").glob("*_oracle.py")]
        wide = [w for w in rejudge.writers(ROOT, names, sorted(set(areas.values())), declared_oracles) if w[3] is not None]
        self.assertGreaterEqual(len(wide), 5)
        for w in wide:
            with self.subTest(w[0]), tempfile.TemporaryDirectory() as tmp:
                for tags, directed in (("g", False), ("d", True)):
                    d = Path(tmp) / "in" / tags
                    d.mkdir(parents=True)
                    (d / "edges.csv").write_text("from,to,weight\n0,1,1.0\n1,2,2.0\n2,0,1.0\n2,3,1.0\n3,4,3.0\n")
                    (d / "meta.json").write_text(json.dumps({"n": 5, "directed": directed, "weighted": True,
                                                             "tags": ["weighted", "onemode"], "source": "plant"}))
                subprocess.run([sys.executable, str(ROOT / "harness" / "oracles" / w[0])], capture_output=True, timeout=300,
                               env=dict(os.environ, NETORACLES_FIXTURES_DIR=tmp + "/in", NETORACLES_GOLDEN_DIR=tmp + "/out"))
                wrote = {(f.parts[-3], f.stem) for f in (Path(tmp) / "out").rglob("*.csv")}
                self.assertTrue(wrote)
                self.assertEqual(sorted(e for o, e in wrote if not rejudge.writes(w, o, areas[e], manifest[e])), [])


def pack_of(files: dict, dest: Path) -> Path:
    try:
        import zstandard
    except ImportError:
        raise unittest.SkipTest("zstandard") from None
    files = {k: v if isinstance(v, bytes) else v.encode() for k, v in files.items()}
    files.setdefault("FILES.sha256", "".join(f"{hashlib.sha256(files[p]).hexdigest()}  {p}\n" for p in sorted(files)).encode())
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as t:
        for name in sorted(files):
            ti = tarfile.TarInfo(name)
            ti.size = len(files[name])
            t.addfile(ti, io.BytesIO(files[name]))
    p = dest / "fuzzpack-x.tar.zst"
    p.write_bytes(zstandard.ZstdCompressor().compress(raw.getvalue()))
    return p


class Judge(unittest.TestCase):
    """A pack of one graph, a path of three nodes, on which one tool answers a wrong diameter."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        meta = {"n": 3, "directed": False, "weighted": False, "tags": ["onemode"], "source": "plant"}
        self.files = {
            "PACK.json": json.dumps({"name": "fuzzpack-x", "harness_commit": head(), "too_large": []}),
            "scripts.json": json.dumps({s: {"status": "ok", "errors": [], "timeouts": []} for s in (DEF, NX)}),
            "graphs/g/edges.csv": "from,to\n0,1\n1,2\n", "graphs/g/meta.json": json.dumps(meta),
            "graphs/case-gone/edges.csv": "from,to\n0,1\n1,2\n", "graphs/case-gone/meta.json": json.dumps(meta),
            f"values/definition/g/{ENTRY}.csv": "value\n2\n", f"values/networkx/g/{ENTRY}.csv": "value\n7\n",
            "values/definition/VERSION": "1\n", "values/networkx/VERSION": "networkx 3.7\n"}
        for p in (ROOT / "harness" / "manifest").glob("*.yaml"):
            self.files[f"manifest/{p.name}"] = p.read_bytes()
        # of the tree itself: its commit may lag behind the manifest being edited
        self.moved = {}
        for name, value in (("export", lambda commit, dest: ROOT), ("reads", lambda tree, scripts: {}),
                            ("changed", lambda *a: self.moved)):
            p = mock.patch.object(rejudge, name, value)
            p.start()
            self.addCleanup(p.stop)

    def judge(self, **kw):
        res = rejudge.judge(pack_of(self.files, self.dir), "f" * 40, **kw)
        return res, rejudge.told(res), rejudge.outcome(res)

    def test_a_wrong_value_is_found_and_both_trees_are_named(self):
        res, text, rc = self.judge()
        self.assertEqual(rc, 1)
        self.assertEqual([(k["entry"], k["key_status"]) for k in res["keys"]], [(ENTRY, "unknown")])
        self.assertIn(f"values made by {head()}", text)
        self.assertIn(f"judged by      {'f' * 40}", text)
        self.assertEqual(res["graphs_left_out"], ["case-gone"])

    def test_a_case_graph_stays_whose_edges_are_the_same_numbers(self):
        head, mine = "from,to,weight\n", "from,to,weight\n0,1,4\n0,2,0.5\n"
        made = {"same": "0,1,4.0\n0,2,0.5\n", "weight": "0,1,4.0\n0,2,0.25\n", "turned": "0,2,0.5\n0,1,4.0\n", "node": "0,1,4\n1,2,0.5\n",
                "more": "0,1,4\n0,2,0.5\n0,2,0.5\n", "fewer": "0,1,4\n", "gone": "0,1,4\n0,2,0.5\n"}
        with tempfile.TemporaryDirectory() as tmp:
            root, cases = Path(tmp) / "pack", Path(tmp) / "cases"
            for name, rows in made.items():
                for d, text in [(root / "graphs" / f"case-{name}", head + rows)] + [(cases / name, mine)] * (name != "gone"):
                    d.mkdir(parents=True)
                    (d / "edges.csv").write_text(text)
            self.assertEqual(rejudge.drop_cases(root, cases), sorted(f"case-{name}" for name in made if name != "same"))
            self.assertEqual([g.name for g in (root / "graphs").iterdir()], ["case-same"])

    def test_the_entry_of_a_changed_script_is_refused_not_judged(self):
        self.moved = {NX: ["harness/oracles/" + NX]}
        with mock.patch.object(rejudge, "drop_cases", lambda root, cases: []):
            res, text, rc = self.judge()
        self.assertEqual((res["keys"], res["values_unread"]), ([], 2))
        self.assertIn(NX, res["refused"][ENTRY])
        self.assertIn(f"entries: {NX} changed", text)
        self.assertNotIn(ENTRY, {s["entry"] for s in res["silences"]})
        import triage
        self.assertEqual(rc, 1 if triage.failing(res, {"unknown"}) else 3)       # never 0

    def test_the_run_and_the_pack_must_name_one_commit(self):
        with self.assertRaisesRegex(SystemExit, "made by"):
            self.judge(values_commit="0" * 40)

    def test_a_file_that_is_not_the_listed_one_is_refused(self):
        listing = "".join(f"{hashlib.sha256(v if isinstance(v, bytes) else v.encode()).hexdigest()}  {p}\n"
                          for p, v in self.files.items())
        self.files["FILES.sha256"] = listing
        self.files[f"values/networkx/g/{ENTRY}.csv"] = "value\n2\n"
        with self.assertRaisesRegex(SystemExit, "is not what FILES.sha256 lists"):
            self.judge()

    def test_a_tree_with_changes_does_not_judge(self):
        with mock.patch.object(rejudge, "git", lambda *a: b" M x\n"), contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaisesRegex(SystemExit, "uncommitted"):
            rejudge.main(["none"])


class Outcome(unittest.TestCase):
    def test_nothing_refused_is_the_only_green(self):
        clean = {"keys": [], "silences": [], "stops": [], "cases": [], "refused": {}, "graphs_left_out": [], "scripts_changed": {},
                 "open": []}
        self.assertEqual(rejudge.outcome(clean), 0)
        self.assertEqual(rejudge.outcome(dict(clean, refused={"x": "y"})), 3)
        self.assertEqual(rejudge.outcome(dict(clean, scripts_changed={"x": ["y"]})), 3)
        self.assertEqual(rejudge.outcome(dict(clean, refused={"x": "y"}, keys=[{"key_status": "changed"}])), 1)
        self.assertEqual([rejudge.outcome(dict(clean, open=[{"new": n}])) for n in (0, 1)], [0, 1])


if __name__ == "__main__":
    unittest.main()
